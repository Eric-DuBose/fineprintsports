"""The recap clock starts a run for a final with no recap, never piles runs up, and stops trying after a few (Dec 29 2026)."""
import collections, datetime as dt, pathlib, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "social"))
import recap_clock as C

NOW = dt.datetime(2026, 12, 29, 22, 0, tzinfo=C.LC.ET)
game = lambda hours, done=False, live=False: dict(away="NYG", home="DET", done=done, live=live, start=NOW - dt.timedelta(hours=hours))


@pytest.fixture
def world(monkeypatch):
    w = {"boards": {"nhl": [], "nba": [], "nfl": []}, "todo": {}, "running": set(), "started": []}
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    monkeypatch.setattr(C, "boards", lambda now: w["boards"])
    monkeypatch.setattr(C, "waiting", lambda s, g: w["todo"].get(s, []))
    monkeypatch.setattr(C, "runs", lambda s: [{"status": "in_progress"}] if s in w["running"] else w.get("runs", []))
    monkeypatch.setattr(C, "refresh", lambda: None)
    monkeypatch.setattr(C, "sh", lambda *c: w["started"].append(c[3]) or "")
    return w


def test_a_final_starts_its_sport_only(world):
    world["todo"] = {"nba": [("build", "1")]}
    assert C.look(NOW, collections.Counter(), {}) and world["started"] == ["nba-live.yml"]


def test_a_sport_with_a_run_going_is_left_alone(world):
    world["todo"] = {"nba": [("build", "1")]}; world["running"] = {"nba"}
    assert C.look(NOW, collections.Counter(), {}) and not world["started"]


def test_tries_run_out_and_then_it_stops(world):
    world["todo"] = {"nhl": [("post", "7")]}; tries, last = collections.Counter(), {}
    for k in range(10): more = C.look(NOW + dt.timedelta(minutes=4 * k), tries, last)
    assert len(world["started"]) == C.TRIES["post"] and not more


def test_one_sport_failing_does_not_stop_the_others(world, monkeypatch):
    def w(s, g):
        if s == "nhl": raise RuntimeError("feed down")
        return [("build", "2")] if s == "nba" else []
    monkeypatch.setattr(C, "waiting", w)
    C.look(NOW, collections.Counter(), {}); assert world["started"] == ["nba-live.yml"]


def test_when_it_keeps_watching():
    assert C.ending("nhl", [game(1.5)], NOW) and C.ending("nhl", [game(3, live=True)], NOW) and C.ending("nhl", None, NOW)
    assert not C.ending("nhl", [game(-3)], NOW) and not C.ending("nhl", [game(3, done=True)], NOW) and not C.ending("nhl", [game(9)], NOW)


def test_nfl_waits_for_the_scoreboard():
    assert C.is_final("2026_16_NYG_DET", [game(3.2, done=True)]) and not C.is_final("2026_16_NYG_DET", [game(3, live=True)])


def test_three_failed_starts_in_a_row_leave_it_to_the_schedule(world):
    run = lambda c, h=.2: dict(status="completed", event="workflow_dispatch", conclusion=c, created_at=(NOW - dt.timedelta(hours=h)).astimezone(dt.timezone.utc).isoformat())
    world["todo"] = {"nhl": [("post", "7")]}
    world["runs"] = [run("failure")] * 3; C.look(NOW, collections.Counter(), {}); assert not world["started"]
    world["runs"] = [run("failure")] * 2 + [run("success")]; C.look(NOW, collections.Counter(), {}); assert world["started"] == ["nhl-live.yml"]
    world["runs"] = [run("failure", 3)] * 3; C.look(NOW, collections.Counter(), {}); assert len(world["started"]) == 2
