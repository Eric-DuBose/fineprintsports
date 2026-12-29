"""The live playoff picture (nfl/live_picture.py): right window, right "before", scores applied once."""
import datetime as dt, pathlib, sys
import pytest

pd = pytest.importorskip("pandas")
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "nfl"), str(ROOT)]
import live_picture as L  # noqa: E402

FIX = ROOT / "tests/fixtures/nfl_2026_through_wk13.csv"


def g(away, home, a, h, state, hour, minute=0):
    return {"away": away, "home": home, "as": a, "hs": h, "state": state, "detail": state,
            "kick": dt.datetime(2026, 12, 13, hour, minute, tzinfo=L.ET)}


@pytest.fixture(scope="module")
def allg():
    return pd.read_csv(FIX, low_memory=False)


@pytest.fixture(scope="module")
def week14(allg):
    left = allg[(allg.season == 2026) & (allg.week == 14)]
    return list(zip(left.away_team, left.home_team))


def test_window(week14):
    (a, b), (c, d), (e, f) = week14[:3]
    games = [g(a, b, 7, 3, "in", 13), g(c, d, 0, 0, "in", 16, 5), g(e, f, 0, 0, "in", 16, 25)]
    assert [x["away"] for x in L.window_of(games)] == [c, e]                       # the latest one
    assert [x["away"] for x in L.window_of(games, games[0]["kick"])] == [a]        # a late 1 PM run keeps its own window
    assert L.window_of([g(a, b, 0, 0, "pre", 13)]) == []


def test_scores_count_once_and_later_games_do_not(allg, week14):
    (a, b), (c, d) = week14[:2]
    games = [g(a, b, 20, 17, "in", 13), g(c, d, 30, 0, "in", 16, 5)]
    base = L.table(allg, 2026)
    r = L.compute(allg, 2026, games, sims=20, start=games[0]["kick"])
    w = lambda rec: [int(x) for x in rec.split("-")]
    assert w(r["teams"][a]["rec"])[0] == w(base[a]["rec"])[0] + 1
    assert w(r["teams"][b]["rec"])[1] == w(base[b]["rec"])[1] + 1
    assert r["teams"][a]["rec0"] == base[a]["rec"]
    assert r["teams"][c]["rec"] == base[c]["rec"]                                  # its game is in a later window
    assert [(f["winner"], f["loser"]) for f in r["flips"]] == [(b, a)]
    for conf in (0, 1):
        assert sorted(v["rank"] for v in r["teams"].values() if v["conf"] == conf) == list(range(1, 17))
    assert "IF EVERY SCORE HOLDS" in L.text(r)


def test_level_score_is_a_tie_and_flips_both_ways(allg, week14):
    a, b = week14[0]
    t = L.table(L.with_scores(allg, 2026, [g(a, b, 10, 10, "in", 13)]), 2026)
    assert t[a]["rec"].count("-") == 2
    assert [(f["as"], f["hs"]) for f in L.flipped(g(a, b, 10, 10, "in", 13))] == [(10, 13), (13, 10)]


def test_unknown_game_stops(allg):
    with pytest.raises(SystemExit):
        L.with_scores(allg, 2026, [g("BUF", "BUF", 1, 0, "in", 13)])


def test_never_prints_certain_unless_settled():
    assert L._pct(1.0, False) == ">99%" and L._pct(0.0, False) == "<1%" and L._pct(1.0, True) == "100%"


def test_card_says_what_the_numbers_say():
    P = pytest.importorskip("visual.phone.nfl_live_picture")
    v = lambda rank, rank0, conf, p, p0, s=None: dict(rec="9-6", rank=rank, rank0=rank0, conf=conf, settled=s, settled0=None, playoffs=p, playoffs0=p0,
                                                      division=0, division0=0, seed1=0, seed10=0)
    T = {"CLE": v(7, 8, 0, .6, .4), "NE": v(8, 7, 0, .3, .8), "DEN": v(2, 2, 0, 1, .99, "berth")}
    s = P.story(T)
    assert "Browns" in s.split("move in")[0] and "Patriots" in s.split("move in")[1] and "Broncos" in s and "clinch a playoff spot" in s
    assert P.movers(T) == [("NE", "playoffs", -50), ("CLE", "playoffs", 20)]
    f = {"winner": "NE", "loser": "NYJ", "moves": [("CLE", 7, 8), ("NE", 8, 7)]}
    assert P.flip_line(f).index("in at 7") < P.flip_line(f).index("out")
    assert P.flip_line(dict(f, moves=[])) is None


def test_final_window_says_final_and_looks_ahead():
    pytest.importorskip("PIL")
    from visual.phone import nfl_live_picture as V
    kick = "2026-12-27T13:00:00-05:00"
    r = {"week": 16, "games": [{"kick": kick, "state": "post"}, {"kick": kick, "state": "post"}]}
    assert V.title(r) == "NFL Week 16: 1 PM finals are in"
    r["games"][1]["state"] = "in"
    assert V.title(r) == "NFL Week 16: If 1 PM games hold"


def test_day_takes_every_started_game_of_that_date():
    et = L.ET
    g = lambda d, h, s: {"kick": dt.datetime(2026, 12, d, h, 0, tzinfo=et), "state": s}
    games = [g(26, 20, "post"), g(27, 20, "post"), g(27, 13, "post"), g(27, 16, "pre"), g(28, 20, "pre")]
    assert [x["kick"].hour for x in L.day_of(games, dt.date(2026, 12, 27))] == [13, 20]


def test_a_single_final_names_its_night_and_keeps_its_date():
    import datetime as dt
    from visual.phone import nfl_live_picture as V
    T = {t: dict(rec="8-7", rank=i % 16 + 1, rank0=i % 16 + 1, div=False, conf=i // 16, settled=None, settled0=None, playoffs=.5, playoffs0=.5,
                 division=.2, division0=.2) for i, t in enumerate(L.S.TEAMS)}
    r = {"week": 16, "games": [dict(away="NYG", home="DET", **{"as": 10, "hs": 17}, state="post", detail="Final", kick="2026-12-28 20:15:00-05:00")],
         "teams": T, "flips": [], "next": []}
    html = str(V.card(r, dt.datetime(2026, 12, 29, 8, 12)))   # drawn the next morning
    assert V.title(r) == "NFL Week 16: Monday final is in"
    assert "Dec 28" in html and "Dec 29" not in html
    assert "odds moved 2 points" in html and "next games could change" not in html
    r["games"][0]["kick"] = "2026-12-27 20:20:00-05:00"
    assert V.title(r) == "NFL Week 16: 8 PM final is in"
