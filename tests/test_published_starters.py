"""Starting goalies come from ESPN's published starters, for the win chance and the card; nobody is guessed (Eric, Dec 28 2026)."""
import datetime as dt, pathlib, sys

import pandas as pd, pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "nhl/game"), str(ROOT / "social"), str(ROOT)]
import news, watch  # noqa: E402


def side(ab, name, kind):
    return dict(team=dict(abbreviation=ab), probables=[dict(name="probableStartingGoalie", displayName="Probable Starting Goalie",
                athlete=dict(displayName=name), status=dict(id="102", name=kind.title(), type=kind))] if name else [])


RAW = dict(events=[dict(competitions=[dict(competitors=[side("CAR", "Pyotr Kochetkov", "expected"), side("TB", "Andrei Vasilevskiy", "confirmed")])]),
                   dict(competitions=[dict(competitors=[side("VAN", None, ""), side("LA", "Anton Forsberg", "expected")])])])


def test_reads_names_and_status():
    p = news.parse_espn_probables(RAW)
    assert p["TBL"] == dict(name="Andrei Vasilevskiy", confirmed=True) and p["CAR"]["confirmed"] is False
    assert "VAN" not in p and "LAK" in p


def report(goalies, injuries=()):
    return dict(source="x", fetched_utc="now", injuries=list(injuries), rosters={}, goalies=goalies, roster_goalies={"CAR": {"77": "New Guy"}})


@pytest.fixture
def world(monkeypatch):
    import types
    ids = {"TBL": 14, "CAR": 12}
    monkeypatch.setitem(sys.modules, "pregame_v3", types.SimpleNamespace(REV=ids, DATA=ROOT / "nhl/game/data"))
    G = pd.DataFrame([dict(gid=9, day=pd.Timestamp("2026-12-28"), h=12, a=14, season=20262027, hw=None)])
    P = pd.read_csv(ROOT / "nhl/game/data/players.csv"); v = int(P[P.name == "Andrei Vasilevskiy"].player_id.iloc[0])
    LU = pd.DataFrame([dict(game_id=9, player_id=v, team_id=14, pos="G")])

    def go(rep):
        monkeypatch.setattr(news, "load_report", lambda *a, **k: rep)
        return news.news_for("2026-12-28", [("TBL", "CAR")], LU, G)
    return go, v


def test_published_starter_reaches_the_model(world):
    go, v = world
    by, status = go(report({"TBL": dict(name="Andrei Vasilevskiy", confirmed=True), "CAR": dict(name="New Guy", confirmed=False)}))
    assert by["TBL"]["starter"] == v and by["TBL"]["starter_confirmed"] and by["CAR"]["starter"] == 77 and "2 of 2" in status


def test_nobody_is_guessed(world):
    go, v = world
    by, status = go(report({}, [dict(team="TBL", name="Andrei Vasilevskiy", status="Out", fantasy="")]))
    assert by["TBL"]["starter"] is None and "0 of 2" in status
    by, status = go(report({"TBL": dict(name="Andrei Vasilevskiy", confirmed=False)}, [dict(team="TBL", name="Andrei Vasilevskiy", status="Out", fantasy="")]))
    assert by["TBL"]["starter"] is None and "also listed out" in status


def test_watch_flags_a_late_change(monkeypatch):
    now = dt.datetime(2026, 12, 28, 22, tzinfo=dt.timezone.utc)
    monkeypatch.setattr(watch, "nhl_games", lambda d: [(1, "TBL at CAR", now + dt.timedelta(hours=2), ("x",))])
    monkeypatch.setattr(watch, "posted", lambda n: dict(starters={"TBL": "Dennis Hildeby", "CAR": "Pyotr Kochetkov"}))
    out = watch.goalie_changes(now, now.date(), news.parse_espn_probables(RAW))
    assert len(out) == 1 and "Hildeby" in out[0] and "Vasilevskiy (confirmed)" in out[0]


def test_unpublished_starter_uses_team_goaltending(monkeypatch):
    pytest.importorskip("sklearn")
    import pregame_v3 as V
    Gi = pd.DataFrame(dict(gid=[1, 2, 3, 9], season=1, t=pd.to_datetime(["2026-12-01", "2026-12-03", "2026-12-05", "2026-12-28"]))).set_index("gid")
    LU = pd.DataFrame(dict(game_id=[1, 2, 3], team_id=5, player_id=[10, 10, 20], pos="G", starter=1))
    monkeypatch.setattr(V, "starter_rating", lambda G, i, s, p: {k: {10: 0.03, 20: 0.0}[g] for k, g in s.items()})
    assert V.team_goaltending(LU, Gi, {}, [(9, 5)])[(9, 5)] == pytest.approx(0.02)
    assert V.team_goaltending(LU, Gi, {}, [(9, 5)], gone={(9, 5): {10}})[(9, 5)] == pytest.approx(0.0)        # he left: only the one still there counts (Gibson, Jan 1 2027)
    assert V.team_goaltending(LU, Gi, {}, [(9, 5)], gone={(9, 5): {10, 20}})[(9, 5)] == pytest.approx(0.02)   # nobody left who has started: the season's average stands
